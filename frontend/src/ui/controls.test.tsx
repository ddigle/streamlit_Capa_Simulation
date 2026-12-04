// Purpose: 시험 — 입력 부품.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Checkbox, Expander, MultiSelect, SearchInput, TextArea, Toggle } from './controls.tsx'

afterEach(() => cleanup())

function Multi(props: { onChange: (value: string[]) => void }) {
  const [value, setValue] = useState<string[]>([])
  return (
    <MultiSelect
      label="분류"
      options={['질문', '개선 요청', '오류 신고', '공지']}
      value={value}
      onChange={(next) => {
        setValue(next)
        props.onChange(next)
      }}
      placeholder="미선택 시 전체"
    />
  )
}

describe('입력 부품', () => {
  it('여럿 고르기 — 고른 차례가 아니라 선택지 차례로 낸다', () => {
    const seen: string[][] = []
    const view = render(<Multi onChange={(value) => seen.push(value)} />)
    // 고른 뒤에도 목록은 열린 채다(지금 st.multiselect 처럼 이어서 고른다).
    fireEvent.click(view.container.querySelector('[aria-haspopup]') as Element)
    fireEvent.click(view.getByText('공지'))
    fireEvent.click(view.getByText('질문'))
    expect(seen.at(-1)).toEqual(['질문', '공지'])
    fireEvent.click(view.getByLabelText('질문 빼기'))
    expect(seen.at(-1)).toEqual(['공지'])
  })

  it('찾기 칸 — 조합 중에는 알리지 않고 조합이 끝나면 한 번', () => {
    const onChange = vi.fn<(value: string) => void>()
    const view = render(<SearchInput label="검색" value="" onChange={onChange} />)
    const input = view.container.querySelector('input') as HTMLInputElement
    fireEvent.compositionStart(input)
    fireEvent.change(input, { target: { value: 'ㄱ' } })
    fireEvent.change(input, { target: { value: '가' } })
    expect(onChange).not.toHaveBeenCalled()
    fireEvent.compositionEnd(input, { target: { value: '가' } })
    expect(onChange).toHaveBeenLastCalledWith('가')
    fireEvent.change(input, { target: { value: '가B' } })
    expect(onChange).toHaveBeenLastCalledWith('가B')
  })

  it('토글 · 체크 · 펼침 — 값을 그대로 알린다', () => {
    const toggled = vi.fn<(value: boolean) => void>()
    const checked = vi.fn<(value: boolean) => void>()
    const opened = vi.fn<(value: boolean) => void>()
    const view = render(
      <>
        <Toggle label="미답변만" checked={false} onChange={toggled} />
        <Checkbox label="삭제 확인" checked={false} onChange={checked} />
        <Expander label="글" open={false} onToggle={opened}>
          <p>안</p>
        </Expander>
      </>,
    )
    fireEvent.click(view.getByText('미답변만'))
    fireEvent.click(view.getByText('삭제 확인'))
    fireEvent.click(view.getByText('글'))
    expect(toggled).toHaveBeenCalledWith(true)
    expect(checked).toHaveBeenCalledWith(true)
    expect(opened).toHaveBeenCalledWith(true)
    expect(view.getByText('안').closest('[hidden]')).not.toBeNull()
  })

  it('글 칸 글자 수 — 초점이 있을 때만 보인다(지금 st.text_area)', () => {
    const view = render(<TextArea label="내용" value="가나" onChange={() => {}} maxLength={4000} dataKey="voc_body" />)
    const count = () => view.container.querySelector<HTMLElement>('.st-count')
    // 글 상자 안에 겹쳐 선다(지금 st.text_area 입력 안내 — 줄 자리 없음), 보이기만 바뀐다.
    expect(count()?.parentElement?.className).toBe('st-textarea-frame')
    expect(count()?.parentElement?.querySelector('textarea')).not.toBeNull()
    expect(count()?.style.visibility).toBe('hidden')
    fireEvent.focus(view.container.querySelector('textarea')!)
    expect(count()?.style.visibility).toBe('')
    expect(count()?.textContent).toBe('2/4000')
    fireEvent.blur(view.container.querySelector('textarea')!)
    expect(count()?.style.visibility).toBe('hidden')
  })

  it('펼침 상자 — 접힌 본문은 hidden(접힌 채 그린다)', () => {
    const view = render(
      <Expander label="글" open={false} onToggle={() => {}}>
        <p>본문</p>
      </Expander>,
    )
    expect(view.container.querySelector('.st-expander-body')?.hasAttribute('hidden')).toBe(true)
  })
})
