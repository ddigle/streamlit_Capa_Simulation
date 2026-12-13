// Purpose: 사이드바 접힘 기억(보드 답 D3-Q6 가) — 넓은 창에서 접으면 이 브라우저에 남아 다시 열어도 접힌 채, 펴면 지워지고, 좁은 창 서랍은 기억에 닿지 않으며, 좁은 창에서 넓은 창으로 바뀌면 기억 값으로 맞추는지 본다.
import { act, cleanup, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { SIDEBAR_FOLD_KEY, SIDEBAR_NARROW, useSidebarFold } from './sidebarFold.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const shellDir = here.slice(0, here.lastIndexOf('/'))

/** 창 폭 흉내 — 좁은 창 질의의 맞음을 바꾸고 change 를 듣는 쪽에 알린다. */
function media(narrow: boolean) {
  const state = { narrow }
  const listeners = new Set<() => void>()
  vi.stubGlobal('matchMedia', (query: string) => ({
    get matches() {
      return query === SIDEBAR_NARROW ? state.narrow : false
    },
    media: query,
    addEventListener: (_type: string, listener: () => void) => listeners.add(listener),
    removeEventListener: (_type: string, listener: () => void) => listeners.delete(listener),
  }))
  return (next: boolean) => {
    state.narrow = next
    for (const listener of [...listeners]) listener()
  }
}

beforeEach(() => window.localStorage.clear())
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  window.localStorage.clear()
})

describe('사이드바 접힘 기억', () => {
  it('넓은 창에서 접으면 다음에 열어도 접힌 채로 시작한다', () => {
    media(false)
    const first = renderHook(() => useSidebarFold())
    expect(first.result.current.fold).toBe('auto')
    act(() => first.result.current.collapse())
    expect(first.result.current.fold).toBe('closed')
    expect(window.localStorage.getItem(SIDEBAR_FOLD_KEY)).toBe('closed')
    first.unmount()
    const again = renderHook(() => useSidebarFold())
    expect(again.result.current.fold).toBe('closed')
  })

  it('넓은 창에서 펴면 기억을 지워 다음에는 펼친 채로 시작한다', () => {
    media(false)
    window.localStorage.setItem(SIDEBAR_FOLD_KEY, 'closed')
    const view = renderHook(() => useSidebarFold())
    expect(view.result.current.fold).toBe('closed')
    act(() => view.result.current.expand())
    expect(view.result.current.fold).toBe('open')
    expect(window.localStorage.getItem(SIDEBAR_FOLD_KEY)).toBeNull()
    view.unmount()
    expect(renderHook(() => useSidebarFold()).result.current.fold).toBe('auto')
  })

  it('좁은 창 서랍을 열고 닫아도 넓은 창 기억은 그대로다', () => {
    media(true)
    window.localStorage.setItem(SIDEBAR_FOLD_KEY, 'closed')
    const view = renderHook(() => useSidebarFold())
    act(() => view.result.current.expand())
    expect(view.result.current.fold).toBe('open')
    act(() => view.result.current.settle())
    expect(view.result.current.fold).toBe('auto')
    act(() => view.result.current.expand())
    act(() => view.result.current.collapse())
    expect(view.result.current.fold).toBe('auto')
    expect(window.localStorage.getItem(SIDEBAR_FOLD_KEY)).toBe('closed')
  })

  it('좁은 창에서 서랍을 연 채 넓은 창으로 바꾸면 기억 값(접힘)으로 맞춘다 — 기억이 없으면 저절로(펼침)', () => {
    const resize = media(true)
    window.localStorage.setItem(SIDEBAR_FOLD_KEY, 'closed')
    const view = renderHook(() => useSidebarFold())
    act(() => view.result.current.expand())
    expect(view.result.current.fold).toBe('open')
    act(() => resize(false))
    expect(view.result.current.fold).toBe('closed')
    expect(window.localStorage.getItem(SIDEBAR_FOLD_KEY)).toBe('closed')
    view.unmount()
    window.localStorage.clear()
    const fresh = media(true)
    const other = renderHook(() => useSidebarFold())
    act(() => other.result.current.expand())
    act(() => fresh(false))
    expect(other.result.current.fold).toBe('auto')
  })

  it('넓은 창에서 좁은 창으로 바뀌는 것은 상태를 건드리지 않는다', () => {
    const resize = media(false)
    const view = renderHook(() => useSidebarFold())
    act(() => view.result.current.collapse())
    act(() => resize(true))
    expect(view.result.current.fold).toBe('closed')
  })

  it('바깥 틀이 이 상태로 사이드바를 세운다(접기 « · 펴기 » · 좁은 창 화면 고름)', () => {
    const shell = fs.readFileSync(`${shellDir}/AppShell.tsx`, 'utf8')
    expect(shell).toContain('useSidebarFold()')
    expect(shell).not.toContain("useState<'auto' | 'open' | 'closed'>('auto')")
    expect(shell).toContain('onCollapse={sidebarFold.collapse}')
    expect(shell).toContain('onSidebar={sidebarFold.expand}')
  })
})
