// Purpose: 시험 — 그림 테마 = <html data-theme>.
import { act, cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { documentTheme, useDocumentTheme } from './theme.ts'

function Shown() {
  return <output>{useDocumentTheme()}</output>
}

afterEach(() => {
  cleanup()
  document.documentElement.removeAttribute('data-theme')
  document.documentElement.removeAttribute('class')
})

describe('그림 테마 = <html data-theme>', () => {
  it('바깥 틀이 data-theme 를 바꾸면 새로고침 없이 따라간다', async () => {
    document.documentElement.setAttribute('data-theme', 'light')
    const view = render(<Shown />)
    expect(view.container.textContent).toBe('light')
    await act(async () => {
      document.documentElement.setAttribute('data-theme', 'dark')
      await Promise.resolve()
    })
    expect(view.container.textContent).toBe('dark')
    expect(documentTheme()).toBe('dark')
  })

  it('다른 속성이 바뀌어도 테마는 data-theme 만 본다(모르는 값 · 없음은 밝게)', async () => {
    document.documentElement.setAttribute('data-theme', 'dark')
    const view = render(<Shown />)
    await act(async () => {
      document.documentElement.setAttribute('class', 'dark')
      document.documentElement.setAttribute('data-theme', 'sepia')
      await Promise.resolve()
    })
    expect(view.container.textContent).toBe('light')
  })
})
