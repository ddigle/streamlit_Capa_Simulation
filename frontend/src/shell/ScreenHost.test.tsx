// Purpose: 시험 — 살려 두기.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { useState, type ReactNode } from 'react'
import { describe, expect, it } from 'vitest'
import { ScreenHost } from './ScreenHost.tsx'

function Counter(props: { name: string }) {
  const [count, setCount] = useState(0)
  return (
    <button type="button" onClick={() => setCount((value) => value + 1)}>
      {props.name}:{count}
    </button>
  )
}

const client = new QueryClient()

function Provide(props: { children: ReactNode }) {
  return <QueryClientProvider client={client}>{props.children}</QueryClientProvider>
}

function Two(props: { active: 'a' | 'b' }) {
  return (
    <Provide>
      <ScreenHost tabKey="a" label="가" active={props.active === 'a'}>
        <Counter name="a" />
      </ScreenHost>
      <ScreenHost tabKey="b" label="나" active={props.active === 'b'}>
        <Counter name="b" />
      </ScreenHost>
    </Provide>
  )
}

describe('살려 두기', () => {
  it('떠난 화면의 상태와 DOM 이 남고 돌아오면 그대로다', () => {
    const view = render(<Two active="a" />)
    fireEvent.click(screen.getByText('a:0'))
    fireEvent.click(screen.getByText('a:1'))
    view.rerender(<Two active="b" />)
    const hidden = view.getByTestId('capa-screen-a')
    expect(hidden.style.display).toBe('none')
    view.rerender(<Two active="a" />)
    expect(screen.getByText('a:2')).toBeTruthy()
  })
})
