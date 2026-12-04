// Purpose: 「다시 읽는 중」 알림 — 화면이 흐림 표지를 단 동안만 바깥 틀(사이드바 화면 줄)에 알리고, 흐리라는 표지가 하나라도 있으면 dim 이다.
import { act, render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { screenReading, useReadingNote, type ReadingRows } from './stale.ts'

describe('다시 읽는 중 알림', () => {
  it('화면이 다시 읽는 동안만 껍데기에 알린다 — 흐리라는 표지가 하나라도 있으면 dim, 표지가 떨어지거나 화면이 숨으면 걷힌다', () => {
    function Note(props: { mark: 'true' | undefined; rows: ReadingRows }) {
      useReadingNote('demo_screen', props.mark, props.rows)
      return null
    }
    const view = render(
      <>
        <Note mark="true" rows="keep" />
        <Note mark={undefined} rows="dim" />
      </>,
    )
    expect(screenReading('demo_screen')).toBe('keep')
    act(() => {
      view.rerender(
        <>
          <Note mark="true" rows="keep" />
          <Note mark="true" rows="dim" />
        </>,
      )
    })
    expect(screenReading('demo_screen')).toBe('dim')
    expect(screenReading('other_screen')).toBeNull()
    view.unmount()
    expect(screenReading('demo_screen')).toBeNull()
  })
})
