// Purpose: 시험 — 같은 축 가로 굴림 한 값(ui/sharedScrollX — D3-Q3 가 · UI-DAT-13 가칭 · UI-PRF-03): 한 그릇을 가로로 굴리면 같은 무리의 다른 그릇이 같은 자리로 따라오고, 새로 선 그릇도 그 자리를 받으며, 무리 밖 그릇은 그대로다.
import { cleanup, fireEvent, render } from '@testing-library/react'
import { useRef, useState } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { SCROLL_X_ATTR, useSharedScrollX } from './sharedScrollX.ts'

afterEach(cleanup)

/** 시험 문서에는 자리 계산이 없다 — 넘치는 그릇(내용 2000 · 보이는 폭 500)으로 둔다. */
function wide(element: HTMLElement | null) {
  if (!element) return
  Object.defineProperty(element, 'scrollWidth', { configurable: true, value: 2000 })
  Object.defineProperty(element, 'clientWidth', { configurable: true, value: 500 })
}

function Rows(props: { count: number }) {
  const root = useRef<HTMLDivElement>(null)
  useSharedScrollX(root, 'months')
  return (
    <div ref={root}>
      {Array.from({ length: props.count }, (_, index) => (
        <div key={index} ref={wide} data-testid={`row-${index}`} {...{ [SCROLL_X_ATTR]: 'months' }} />
      ))}
      <div data-testid="other" {...{ [SCROLL_X_ATTR]: 'days' }} />
    </div>
  )
}

function scrollTo(element: HTMLElement, x: number) {
  element.scrollLeft = x
  element.dispatchEvent(new Event('scroll'))
}

describe('같은 축 가로 굴림 한 값', () => {
  it('한 그릇을 굴리면 같은 무리 그릇이 모두 같은 자리 — 무리 밖은 그대로', () => {
    const view = render(<Rows count={3} />)
    const rows = [0, 1, 2].map((index) => view.getByTestId(`row-${index}`))
    scrollTo(rows[1]!, 222)
    expect(rows.map((row) => row.scrollLeft)).toEqual([222, 222, 222])
    expect(view.getByTestId('other').scrollLeft).toBe(0)
    scrollTo(rows[2]!, 74)
    expect(rows.map((row) => row.scrollLeft)).toEqual([74, 74, 74])
  })

  it('따라 옮긴 그릇의 굴림 알림은 되돌아 퍼지지 않고 · 새로 선 그릇은 지금 자리를 받는다', () => {
    function Grow() {
      const [count, setCount] = useState(2)
      return (
        <>
          <button type="button" onClick={() => setCount(count + 1)}>
            더
          </button>
          <Rows count={count} />
        </>
      )
    }
    const view = render(<Grow />)
    const first = view.getByTestId('row-0')
    const second = view.getByTestId('row-1')
    scrollTo(first, 300)
    // 따라온 그릇의 알림(값이 같음)은 아무것도 바꾸지 않는다.
    second.dispatchEvent(new Event('scroll'))
    expect([first.scrollLeft, second.scrollLeft]).toEqual([300, 300])
    fireEvent.click(view.getByText('더'))
    expect(view.getByTestId('row-2').scrollLeft).toBe(300)
  })

  it('끝에 막혀 덜 간 그릇의 알림은 앞 그릇을 끌어당기지 않는다', () => {
    const view = render(<Rows count={2} />)
    const first = view.getByTestId('row-0')
    const second = view.getByTestId('row-1')
    Object.defineProperty(second, 'scrollWidth', { configurable: true, value: 600 })
    scrollTo(first, 300)
    // 내용이 짧은 그릇은 끝(100)에서 멈춘다 — 그 알림은 거른다.
    scrollTo(second, 100)
    expect(first.scrollLeft).toBe(300)
  })
})
