// Purpose: 기준 정보 「표 조건」 카드 여러 고름 — 지금 st.multiselect(select_all=True) 처럼 「Select all」 · 찾은 것만 「Select n matches」 · 지우기, 조회 조건 「공정」 판 찾기 글 Esc(찾기 칸이 받은 Esc 만 글을 지움).
import { cleanup, fireEvent, render } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { MultiPick, ProcessDialog } from './pickers.tsx'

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

describe('조회 조건 「공정」 판', () => {
  it('열면 찾기 칸에 초점 · 찾기 글이 있으면 Esc 는 글만 지우고 키를 막아 판을 둔다 — 거듭해도 같다(지금 process_field.js)', () => {
    let closed = 0
    const view = render(<ProcessDialog options={OPTIONS} selected={[]} onClose={() => (closed += 1)} onApply={() => {}} />)
    const search = view.getByRole('textbox', { name: '찾기' })
    expect(document.activeElement).toBe(search)
    for (let round = 0; round < 4; round += 1) {
      fireEvent.change(search, { target: { value: 'M' } })
      // 막지 않으면 브라우저가 팝업에 닫기 요청(cancel)을 보낸다 — 그 cancel 은 거듭 막을 수 없다(Chrome).
      expect([round, fireEvent.keyDown(search, { key: 'Escape' })]).toEqual([round, false])
      expect((search as HTMLInputElement).value).toBe('')
      // 눌러 둔 Esc — 글을 지운 뒤의 되풀이(repeat) keydown 도 막아 팝업이 남는다(지금 process_field · st.dialog).
      expect([round, fireEvent.keyDown(search, { key: 'Escape', repeat: true })]).toEqual([round, false])
    }
    // 글이 없으면 Esc 를 막지 않고 cancel 도 막지 않는다 — 브라우저가 팝업을 닫는다.
    expect(fireEvent.keyDown(search, { key: 'Escape' })).toBe(true)
    const dialog = view.container.querySelector('dialog') as HTMLDialogElement
    const cancel = new Event('cancel', { cancelable: true })
    fireEvent(dialog, cancel)
    expect(cancel.defaultPrevented).toBe(false)
    expect(closed).toBe(0)
  })

  it('찾기 글이 있어도 찾기 칸 밖(팝업 칸 · 공정 단추)에서 누른 Esc 는 막지 않고 글도 두어 팝업이 닫힌다 — 찾기 칸이 받은 Esc 만 글을 지운다(지금 process_field · 보드 D7-KEYS ⑥)', () => {
    const view = render(<ProcessDialog options={OPTIONS} selected={[]} onClose={() => {}} onApply={() => {}} />)
    const search = view.getByRole('textbox', { name: '찾기' }) as HTMLInputElement
    const dialog = view.container.querySelector('dialog') as HTMLDialogElement
    for (const from of [dialog, view.getByRole('button', { name: 'Main' })]) {
      fireEvent.change(search, { target: { value: 'M' } })
      from.focus()
      // 막지 않으면 브라우저가 팝업에 닫기 요청(cancel)을 보내 팝업이 닫힌다(지금 앱 — 팝업 제목을 눌러 둔 Esc 에 팝업 닫힘).
      expect([from.tagName, fireEvent.keyDown(from, { key: 'Escape' })]).toEqual([from.tagName, true])
      expect(search.value).toBe('M')
    }
    // 찾기 칸이 받은 Esc 는 여전히 글만 지운다.
    expect(fireEvent.keyDown(search, { key: 'Escape' })).toBe(false)
    expect(search.value).toBe('')
  })
})
