// Purpose: Guide 보던 자리(개편 shell-20) — 화면 A 의 Guide 를 굴려 닫고 다시 열면 같은 자리, 화면 B 는 제 자리(처음이면 맨 위), 저장소가 던지면 맨 위. 굴림 칸은 대화상자 자신.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Guide } from '../api/queries.ts'
import { GUIDE_SCROLL_KEY, GuideDialog, guideScroll } from './GuideDialog.tsx'

function guide(screen: string): Guide {
  return { screen, title: screen, heading: `${screen} Guide`, blocks: [] }
}

function setup() {
  const client = new QueryClient()
  client.setQueryData(['guide', 'static_capa'], guide('static_capa'))
  client.setQueryData(['guide', 'voc'], guide('voc'))
  const wrap = (node: ReactNode) => <QueryClientProvider client={client}>{node}</QueryClientProvider>
  const view = render(wrap(<GuideDialog screen={null} onClose={() => {}} />))
  const show = (screen: string | null) => view.rerender(wrap(<GuideDialog screen={screen} onClose={() => {}} />))
  const dialog = () => view.container.querySelector('dialog') as HTMLDialogElement
  // 대화상자를 굴린다 — 굴림 칸은 대화상자 자신(머리도 함께 구름 — popup-head (가)).
  const scroll = (top: number) =>
    act(() => {
      dialog().scrollTop = top
      dialog().dispatchEvent(new Event('scroll'))
    })
  return { show, dialog, scroll }
}

beforeEach(() => {
  window.sessionStorage.clear()
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('Guide 보던 자리', () => {
  it('화면 A 를 굴려 닫고 다시 열면 같은 자리, 화면 B 는 제 자리(처음이면 맨 위)', () => {
    const { show, dialog, scroll } = setup()
    act(() => show('static_capa'))
    expect(dialog().open).toBe(true)
    expect(dialog().scrollTop).toBe(0)
    scroll(320)
    act(() => show(null))
    expect(dialog().open).toBe(false)
    act(() => show('static_capa'))
    expect(dialog().scrollTop).toBe(320)
    act(() => show(null))
    act(() => show('voc'))
    expect(dialog().scrollTop).toBe(0)
    scroll(48)
    act(() => show(null))
    act(() => show('static_capa'))
    expect(dialog().scrollTop).toBe(320)
    act(() => show(null))
    act(() => show('voc'))
    expect(dialog().scrollTop).toBe(48)
    expect(JSON.parse(window.sessionStorage.getItem(GUIDE_SCROLL_KEY) ?? '{}')).toEqual({ static_capa: 320, voc: 48 })
  })

  it('닫힌 동안의 굴림(빈 대화상자)은 적지 않는다', () => {
    const { show, dialog, scroll } = setup()
    act(() => show('static_capa'))
    scroll(200)
    act(() => show(null))
    scroll(0)
    act(() => show('static_capa'))
    expect(dialog().scrollTop).toBe(200)
  })

  it('저장소가 던지면 맨 위에서 연다', () => {
    const { show, dialog, scroll } = setup()
    act(() => show('static_capa'))
    scroll(320)
    act(() => show(null))
    vi.spyOn(window.sessionStorage, 'getItem').mockImplementation(() => {
      throw new Error('blocked')
    })
    act(() => show('static_capa'))
    expect(dialog().scrollTop).toBe(0)
    expect(guideScroll('static_capa')).toBe(0)
  })
})
