// Purpose: 공용 고르기 묶음 · 라디오 · 칩 고르기(규격 K6)의 변형과 글쇠 — 묶음은 단추마다 Tab 으로 닿고 잠긴 갈래가 까닭을 말하며, 라디오는 브라우저 라디오 그대로고, 칩은 켬을 부르는 쪽이 쥔다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { TIP_DELAY_FALLBACK_MS } from '../Tip.tsx'
import { Pills } from './Pills.tsx'
import { Radio } from './Radio.tsx'
import { Segmented } from './Segmented.tsx'

afterEach(() => {
  vi.useRealTimers()
  cleanup()
})

const VIEWS = [
  { value: 'value', label: '값' },
  { value: 'diff', label: '차이', why: '비교 시나리오가 없습니다' },
  { value: 'percent', label: '% 차이', pending: true },
]

describe('공용 고르기 묶음', () => {
  it('단추마다 Tab 으로 닿고(화살표 키 없음), 고른 것을 다시 눌러도 알리지 않는다', () => {
    const pick = vi.fn<(value: string) => void>()
    const { getAllByRole, getByRole } = render(<Segmented label="보기" options={VIEWS} value="value" onChange={pick} size="sm" name="demo" />)
    const group = getByRole('group', { name: '보기' })
    expect([group.dataset.size, group.dataset.key]).toEqual(['sm', 'demo'])
    const items = getAllByRole('button')
    expect(items.map((item) => [item.getAttribute('aria-pressed'), item.tabIndex])).toEqual([
      ['true', 0],
      ['false', 0],
      ['false', 0],
    ])
    items[0]?.focus()
    fireEvent.keyDown(items[0] as HTMLElement, { key: 'ArrowRight' })
    expect(document.activeElement).toBe(items[0])
    for (const item of items) fireEvent.click(item)
    expect(pick.mock.calls).toEqual([['percent']])
  })

  it('잠긴 갈래는 초점을 받아 까닭 풍선을 열고 누름만 막는다', () => {
    vi.useFakeTimers()
    const { getAllByRole } = render(<Segmented label="보기" options={VIEWS} value="value" onChange={() => undefined} />)
    const locked = getAllByRole('button')[1] as HTMLButtonElement
    expect([locked.disabled, locked.getAttribute('aria-disabled')]).toEqual([false, 'true'])
    fireEvent.pointerEnter(locked, { pointerType: 'mouse' })
    act(() => vi.advanceTimersByTime(TIP_DELAY_FALLBACK_MS))
    expect(document.querySelector('[role=tooltip]:not([hidden])')?.textContent).toBe('비교 시나리오가 없습니다')
  })

  it('묶음째 잠그면 모든 갈래가 잠기고, 보이는 이름표는 legend 다', () => {
    const { container, getAllByRole } = render(<Segmented label="보기" labelShown disabled options={[VIEWS[0]!, VIEWS[2]!]} value="value" onChange={() => undefined} />)
    expect(container.querySelector('legend')?.textContent).toBe('보기')
    expect(getAllByRole('button').map((item) => (item as HTMLButtonElement).disabled)).toEqual([true, true])
  })

  it('남은 일이 있는 갈래는 점과 함께 말로도 알린다', () => {
    const { getByRole } = render(<Segmented label="보기" options={VIEWS} value="value" onChange={() => undefined} />)
    expect(getByRole('button', { name: /% 차이.*적용 전 편집 있음/ })).toBeTruthy()
  })
})

describe('공용 라디오', () => {
  it('브라우저 라디오라 한 묶음 이름을 쓰고, 곁글 · 잠긴 까닭을 갈래마다 단다', () => {
    const pick = vi.fn<(value: string) => void>()
    const { container, getByRole, getAllByRole } = render(
      <Radio
        label="리비전"
        options={[
          { value: 'r2', label: 'r2', caption: '가용 보정' },
          { value: 'r1', label: 'r1' },
          { value: 'r0', label: 'r0', why: '보관된 리비전입니다' },
        ]}
        value="r2"
        onChange={pick}
      />,
    )
    expect(getByRole('radiogroup', { name: '리비전' }).querySelector('.kit-radio-caption')?.textContent).toBe('가용 보정')
    const items = getAllByRole('radio') as HTMLInputElement[]
    expect([new Set(items.map((item) => item.name)).size, items.map((item) => item.checked), items.map((item) => item.disabled)]).toEqual([1, [true, false, false], [false, false, true]])
    expect(container.querySelector('.kit-radio-why')?.getAttribute('tabindex')).toBe('0')
    fireEvent.click(items[1] as HTMLElement)
    expect(pick).toHaveBeenCalledWith('r1')
  })
})

describe('공용 칩 고르기', () => {
  it('켬은 부르는 쪽이 쥐고, 누르면 값과 차례를 넘긴다 — 잠긴 칩은 누르지 못한다', () => {
    const press = vi.fn<(value: string, index: number) => void>()
    const { getByRole, getAllByRole } = render(
      <Pills
        label="표시"
        options={[
          { value: 'a', label: 'A' },
          { value: 'b', label: 'B' },
          { value: 'c', label: 'C', disabled: true },
        ]}
        selected={['a']}
        onPress={press}
      />,
    )
    expect(getByRole('group', { name: '표시' }).className).toBe('kit-pills')
    const items = getAllByRole('button')
    expect(items.map((item) => item.getAttribute('aria-pressed'))).toEqual(['true', 'false', 'false'])
    for (const item of items) fireEvent.click(item)
    expect(press.mock.calls).toEqual([
      ['a', 0],
      ['b', 1],
    ])
  })
})
