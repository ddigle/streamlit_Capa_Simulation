// Purpose: 공용 고르기 묶음 · 라디오 · 칩 고르기(규격 K6)의 변형과 글쇠 — 묶음은 Tab 한 번으로 닿아 화살표로 고르고(잇달아 누르면 마지막 한 번) 잠긴 갈래가 까닭을 말하며, 라디오는 브라우저 라디오 그대로고, 칩은 켬을 부르는 쪽이 쥔다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { TIP_DELAY_FALLBACK_MS } from '../Tip.tsx'
import { Pills } from './Pills.tsx'
import { Radio } from './Radio.tsx'
import { PICK_HOLD_MS, PICK_SETTLE_MS } from './roving.ts'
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
  const stops = (items: HTMLElement[]) => items.map((item) => item.tabIndex)
  const key = (item: Element | null, name: string, init: object = {}) => fireEvent.keyDown(item as HTMLElement, { key: name, ...init })

  it('Tab 한 번으로 고른 갈래에 닿고, 고른 것을 다시 눌러도 알리지 않는다', () => {
    const pick = vi.fn<(value: string) => void>()
    const { getAllByRole, getByRole } = render(<Segmented label="보기" options={VIEWS} value="value" onChange={pick} size="sm" name="demo" />)
    const group = getByRole('group', { name: '보기' })
    expect([group.dataset.size, group.dataset.key]).toEqual(['sm', 'demo'])
    const items = getAllByRole('button')
    expect([items.map((item) => item.getAttribute('aria-pressed')), stops(items)]).toEqual([
      ['true', 'false', 'false'],
      [0, -1, -1],
    ])
    for (const item of items) fireEvent.click(item)
    expect(pick.mock.calls).toEqual([['percent']])
  })

  it('화살표는 곧바로 고름을 옮기고, 잇달아 눌러도 멈춘 뒤 마지막 고름을 한 번만 알린다(UI-PRF-02)', () => {
    vi.useFakeTimers()
    const pick = vi.fn<(value: string) => void>()
    const options = ['a', 'b', 'c', 'd'].map((value) => ({ value, label: value }))
    const draw = (value: string) => <Segmented label="보기" options={options} value={value} onChange={pick} />
    const { getAllByRole, rerender } = render(draw('a'))
    const items = getAllByRole('button')
    const pressed = () => items.findIndex((item) => item.getAttribute('aria-pressed') === 'true')
    act(() => items[0]?.focus())
    const walked = ['ArrowRight', 'ArrowRight', 'ArrowRight', 'ArrowRight', 'ArrowLeft', 'Home', 'End'].map((name) => {
      key(document.activeElement, name)
      act(() => vi.advanceTimersByTime(PICK_SETTLE_MS - 1))
      return [items.indexOf(document.activeElement as HTMLElement), pressed()]
    })
    expect(walked).toEqual([1, 2, 3, 0, 3, 0, 3].map((at) => [at, at]))
    expect(pick).not.toHaveBeenCalled()
    act(() => vi.advanceTimersByTime(1))
    expect(pick.mock.calls).toEqual([['d']])
    // 값이 따라오기 전에도 옮긴 고름이 보이고, 따라오면 값이 고름이다.
    expect([pressed(), stops(items)]).toEqual([3, [-1, -1, -1, 0]])
    rerender(draw('d'))
    expect(pressed()).toBe(3)
    rerender(draw('b'))
    expect(pressed()).toBe(1)
    // 제자리로 돌아오면 알릴 것이 없다.
    act(() => items[1]?.focus())
    key(items[1] ?? null, 'ArrowRight')
    key(items[2] ?? null, 'ArrowLeft')
    act(() => vi.advanceTimersByTime(PICK_SETTLE_MS))
    expect(pick).toHaveBeenCalledTimes(1)
  })

  it('Enter · Space · 마우스로 누르거나 묶음을 떠나거나 화면이 걷히면 기다리지 않고 한 번 알린다', () => {
    vi.useFakeTimers()
    const options = ['a', 'b', 'c'].map((value) => ({ value, label: value }))
    const told = (leave: (items: HTMLElement[], unmount: () => void) => void) => {
      const pick = vi.fn<(value: string) => void>()
      const view = render(<Segmented label="보기" options={options} value="a" onChange={pick} />)
      const items = view.getAllByRole('button')
      act(() => items[0]?.focus())
      key(items[0] ?? null, 'ArrowRight')
      act(() => leave(items, view.unmount))
      const calls = pick.mock.calls.map(([value]) => value)
      act(() => vi.advanceTimersByTime(PICK_SETTLE_MS))
      expect(pick).toHaveBeenCalledTimes(calls.length)
      view.unmount()
      return calls
    }
    expect(told((items) => fireEvent.click(items[1] as HTMLElement))).toEqual(['b'])
    expect(told((items) => fireEvent.click(items[2] as HTMLElement))).toEqual(['c'])
    expect(told((items) => items[1]?.blur())).toEqual(['b'])
    expect(told((_items, unmount) => unmount())).toEqual(['b'])
  })

  it('알린 고름을 서버가 되써 값이 그대로면 다시 값을 보인다 — 고르지 않은 갈래가 고른 것처럼 남지 않는다', () => {
    vi.useFakeTimers()
    const options = ['a', 'b'].map((value) => ({ value, label: value }))
    const { getAllByRole } = render(<Segmented label="보기" options={options} value="a" onChange={() => undefined} />)
    const items = getAllByRole('button')
    const pressed = () => items.map((item) => item.getAttribute('aria-pressed'))
    act(() => items[0]?.focus())
    key(items[0] ?? null, 'ArrowRight')
    act(() => vi.advanceTimersByTime(PICK_SETTLE_MS + PICK_HOLD_MS - 1))
    expect(pressed()).toEqual(['false', 'true'])
    act(() => vi.advanceTimersByTime(1))
    expect([pressed(), document.activeElement]).toEqual([['true', 'false'], items[1]])
  })

  it('손 고르기 묶음은 화살표가 초점만 옮긴다 — Enter · Space(누름)로 고른다', () => {
    vi.useFakeTimers()
    const pick = vi.fn<(value: string) => void>()
    const options = ['a', 'b', 'c'].map((value) => ({ value, label: value }))
    const { getAllByRole } = render(<Segmented label="보기" options={options} value="a" onChange={pick} manual />)
    const items = getAllByRole('button')
    act(() => items[0]?.focus())
    key(items[0] ?? null, 'End')
    act(() => vi.advanceTimersByTime(PICK_SETTLE_MS * 2))
    expect([document.activeElement, items.map((item) => item.getAttribute('aria-pressed')), stops(items)]).toEqual([items[2], ['true', 'false', 'false'], [-1, -1, 0]])
    expect(pick).not.toHaveBeenCalled()
    fireEvent.click(items[2] as HTMLElement)
    expect(pick.mock.calls).toEqual([['c']])
    act(() => items[2]?.blur())
    expect(stops(items)).toEqual([0, -1, -1])
  })

  it('숨은 라디오 겉도 같은 글쇠다 — ↑ ↓ 도 옮기고, 초점만 옮긴 갈래는 Enter 로도 고른다', () => {
    vi.useFakeTimers()
    const pick = vi.fn<(value: string) => void>()
    const options = ['a', 'b', 'c'].map((value) => ({ value, label: value }))
    const draw = (manual: boolean) => <Segmented look="stl" label="보기" options={options} value="a" onChange={pick} manual={manual} />
    const { getAllByRole, rerender } = render(draw(false))
    const items = getAllByRole('radio') as HTMLInputElement[]
    act(() => items[0]?.focus())
    key(items[0] ?? null, 'ArrowDown')
    key(items[1] ?? null, 'ArrowDown')
    expect(items.map((item) => item.checked)).toEqual([false, false, true])
    act(() => vi.advanceTimersByTime(PICK_SETTLE_MS))
    expect(pick.mock.calls).toEqual([['c']])
    act(() => items[2]?.blur())
    rerender(draw(true))
    act(() => items[0]?.focus())
    key(items[0] ?? null, 'ArrowRight')
    act(() => vi.advanceTimersByTime(PICK_SETTLE_MS))
    expect([document.activeElement, pick.mock.calls.length]).toEqual([items[1], 1])
    key(items[1] ?? null, 'Enter')
    expect(pick.mock.calls).toEqual([['c'], ['b']])
  })

  it('잠겨 초점을 못 받는 갈래는 건너뛰고, 까닭이 있는 잠긴 갈래는 초점만 받는다 — 조합 키는 브라우저에 남긴다', () => {
    vi.useFakeTimers()
    const pick = vi.fn<(value: string) => void>()
    const options = [
      { value: 'a', label: 'A' },
      { value: 'b', label: 'B', disabled: true },
      { value: 'c', label: 'C', why: '비교 시나리오가 없습니다' },
    ]
    const { getAllByRole, rerender } = render(<Segmented label="보기" options={options} value="a" onChange={pick} />)
    const items = getAllByRole('button')
    act(() => items[0]?.focus())
    expect(key(items[0] ?? null, 'ArrowRight', { altKey: true })).toBe(true)
    expect(document.activeElement).toBe(items[0])
    expect(key(items[0] ?? null, 'ArrowRight')).toBe(false)
    act(() => vi.advanceTimersByTime(PICK_SETTLE_MS))
    expect([document.activeElement, pick.mock.calls.length]).toEqual([items[2], 0])
    act(() => items[2]?.blur())
    // 고른 갈래가 없거나 잠겼어도 Tab 이 닿는 자리는 하나 있다.
    rerender(<Segmented label="보기" options={options} value={null} onChange={pick} />)
    expect(stops(items)).toEqual([0, -1, -1])
    rerender(<Segmented label="보기" options={options} value="b" onChange={pick} />)
    expect(stops(items)).toEqual([0, -1, -1])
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
