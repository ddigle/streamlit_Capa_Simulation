// Purpose: 기준 정보 「표 조건」 카드 여러 고름 — 지금 st.multiselect(select_all=True) 처럼 「Select all」 · 찾은 것만 「Select n matches」 · 지우기.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { MultiPick } from './pickers.tsx'

afterEach(() => cleanup())

const OPTIONS = [
  { value: 'Main', text: 'Main' },
  { value: 'MI', text: 'MI' },
  { value: 'Sub', text: 'Sub' },
]

function Pick(props: { seen: string[][] }) {
  const [selected, setSelected] = useState<string[]>([])
  return (
    <MultiPick
      label="Area"
      options={OPTIONS}
      selected={selected}
      placeholder="전체"
      dataKey="pick"
      selectAll="Select all"
      selectMatches="Select {n} matches"
      onChange={(next) => {
        props.seen.push(next)
        setSelected(next)
      }}
    />
  )
}

describe('표 조건 여러 고름', () => {
  it('펼친 목록 맨 위 「Select all」 은 모두 담고, 다 담으면 줄이 사라진다', () => {
    const seen: string[][] = []
    const view = render(<Pick seen={seen} />)
    fireEvent.click(view.getByRole('button', { name: 'Area' }))
    fireEvent.click(view.getByText('Select all'))
    expect(seen.at(-1)).toEqual(['Main', 'MI', 'Sub'])
    expect(view.queryByText('Select all')).toBeNull()
  })

  it('찾기 글이 있으면 맞는 것만 「Select n matches」 로 담고 선택지 차례를 지킨다', () => {
    const seen: string[][] = []
    const view = render(<Pick seen={seen} />)
    fireEvent.click(view.getByRole('button', { name: 'Area' }))
    fireEvent.click(view.getByText('Sub'))
    fireEvent.change(view.getByLabelText('찾기'), { target: { value: 'm' } })
    fireEvent.click(view.getByText('Select 2 matches'))
    expect(seen.at(-1)).toEqual(['Main', 'MI', 'Sub'])
  })

  it('고른 것이 있을 때만 칸 끝 지우기가 서고 누르면 「전체」 로 돌아간다', () => {
    const seen: string[][] = []
    const view = render(<Pick seen={seen} />)
    expect(view.container.querySelector('[data-key=pick_clear]')).toBeNull()
    fireEvent.click(view.getByRole('button', { name: 'Area' }))
    fireEvent.click(view.getByText('MI'))
    fireEvent.click(view.container.querySelector('[data-key=pick_clear]') as Element)
    expect(seen.at(-1)).toEqual([])
    expect(view.getByText('전체')).toBeTruthy()
  })
})
