// Purpose: 탭 메뉴 여럿 닫기(개편 shell-03 · close-many (가)) — 탭 오른쪽 누름 · 메뉴 키 · Shift+F10 으로 「다른 탭 모두 닫기」 · 「모두 닫기」, 적용 전 편집이 섞이면 한 번만 묻고(확인 = 모두 · 취소 = 하나도), 고정 탭은 남고, Esc 는 탭 단추로, 탭 줄 밖은 가로채지 않는다.
import { act, cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { HOME_SCREEN } from '../router/router.ts'
import { localEditsStore } from '../state/localEdits.ts'
import { createShellStore, useShell, type ShellStore } from '../state/shell.ts'
import { closingTabs, runCloseMany } from './closeMany.ts'
import { PageTabs } from './PageTabs.tsx'
import type { Manifest } from '../api/types.ts'

// 지금 탭 줄 글(page_tabs.TEXT) + React 전용 새 글(api/shell_texts.py) — 껍데기 목록이 싣는 그 글.
const TEXTS: Manifest['texts']['tabs'] = {
  nav: '열린 화면',
  close: '{label} 닫기',
  pin: '{label} 고정',
  limit: '',
  moved: '{label} 탭을 {index}번째로 옮겼습니다',
  wip: '구현중',
  dirty: '저장·적용하지 않은 것이 있습니다',
  leave: '적용하지 않은 편집이 사라집니다 — {list}\n이 화면을 떠날까요?',
  menu: '{label} 탭 메뉴',
  close_others: '다른 탭 모두 닫기',
  close_all: '모두 닫기',
}
const LABELS: Record<string, string> = {
  [HOME_SCREEN]: 'HOME',
  static_capa: 'Static Capa',
  production_plan: '생산 계획',
  calculation_result: '산출 결과',
  scenario_management: '시나리오 관리',
  standard_target_capa: '표준 목표',
}

function Harness(props: { store: ShellStore }) {
  const tabs = useShell(props.store, (state) => state.tabs)
  const pinned = useShell(props.store, (state) => state.pinned)
  const active = useShell(props.store, (state) => state.active)
  const views = tabs.map((key) => ({
    key,
    label: LABELS[key] ?? key,
    icon: null,
    pinned: pinned.includes(key),
    implementing: false,
    // 시나리오 관리는 주황 점만(서버 편집본 — 닫아도 남아 묻지 않음).
    dirty: key === 'scenario_management' ? '적어 둔 답변 2건' : undefined,
  }))
  return (
    <PageTabs
      tabs={views}
      active={active}
      texts={TEXTS}
      onGo={(key) => props.store.getState().open(key)}
      onClose={(key) => props.store.getState().close(key)}
      onPin={(key) => props.store.getState().togglePin(key)}
      onMove={(key, index) => props.store.getState().move(key, index)}
      onCloseMany={(key, mode) => runCloseMany(props.store, key, mode, TEXTS.leave)}
    />
  )
}

/** HOME(고정) + 다섯 = 탭 여섯 — 생산 계획에 적용 전 편집(작은 편집표 DEMO-PKG-A 칸) 하나. */
function six(): ShellStore {
  const store = createShellStore(HOME_SCREEN)
  for (const key of ['static_capa', 'production_plan', 'calculation_result', 'scenario_management', 'standard_target_capa']) store.getState().open(key)
  localEditsStore.getState().set('production_plan', { page: '생산 계획', names: ['PKG PLAN'], top: '' })
  return store
}

const tab = (root: HTMLElement, key: string) => root.querySelector<HTMLElement>(`[data-tab="${key}"]`) as HTMLElement
const label = (root: HTMLElement, key: string) => tab(root, key).querySelector<HTMLElement>('.capa-page-tab-label') as HTMLElement
const menu = () => document.querySelector<HTMLElement>('[data-testid="capa-tab-menu"]')
const item = (name: string) => [...document.querySelectorAll<HTMLButtonElement>('[role="menuitem"]')].find((node) => node.textContent === name) as HTMLButtonElement

// 브라우저 확인 창(happy-dom 에는 없음) — 시험마다 답을 정한다.
const confirm = vi.fn<(text: string) => boolean>()

beforeEach(() => {
  localEditsStore.setState({ edits: {} })
  confirm.mockReset()
  vi.stubGlobal('confirm', confirm)
  vi.stubGlobal('requestAnimationFrame', (run: FrameRequestCallback) => {
    run(0)
    return 0
  })
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('탭 메뉴 여럿 닫기', () => {
  it('탭을 오른쪽 누르면 메뉴(role=menu — 이름 「<탭> 탭 메뉴」) — 「다른 탭 모두 닫기」 는 적용 전 편집이 섞이면 한 번 묻고, 확인이면 고정 HOME · 누른 탭만 남는다', () => {
    const store = six()
    const view = render(<Harness store={store} />)
    act(() => {
      fireEvent.contextMenu(tab(view.container, 'calculation_result'), { clientX: 420, clientY: 90 })
    })
    expect(menu()?.getAttribute('role')).toBe('menu')
    expect(menu()?.getAttribute('aria-label')).toBe('산출 결과 탭 메뉴')
    expect([...document.querySelectorAll('[role="menuitem"]')].map((node) => node.textContent)).toEqual(['다른 탭 모두 닫기', '모두 닫기'])
    confirm.mockReturnValue(true)
    act(() => {
      fireEvent.click(item('다른 탭 모두 닫기'))
    })
    expect(confirm).toHaveBeenCalledTimes(1)
    expect(confirm.mock.calls[0]?.[0]).toBe('적용하지 않은 편집이 사라집니다 — 생산 계획 · PKG PLAN\n이 화면을 떠날까요?')
    expect(store.getState().tabs).toEqual([HOME_SCREEN, 'calculation_result'])
    expect(store.getState().active).toBe('calculation_result')
    // 확인해 닫은 탭의 적용 전 편집 표지는 걷힌다.
    expect(localEditsStore.getState().edits.production_plan).toBeUndefined()
    expect(menu()).toBeNull()
  })

  it('취소면 하나도 닫지 않는다 — 편집도 그대로', () => {
    const store = six()
    const view = render(<Harness store={store} />)
    act(() => {
      fireEvent.contextMenu(tab(view.container, 'static_capa'), { clientX: 200, clientY: 90 })
    })
    confirm.mockReturnValue(false)
    act(() => {
      fireEvent.click(item('다른 탭 모두 닫기'))
    })
    expect(confirm).toHaveBeenCalledTimes(1)
    expect(store.getState().tabs).toHaveLength(6)
    expect(localEditsStore.getState().edits.production_plan).toBeDefined()
  })

  it('적용 전 편집이 없으면(주황 점만 있어도) 묻지 않고, 「모두 닫기」 도 고정 탭은 남는다', () => {
    const store = six()
    localEditsStore.setState({ edits: {} })
    const view = render(<Harness store={store} />)
    act(() => {
      fireEvent.contextMenu(tab(view.container, 'standard_target_capa'), { clientX: 600, clientY: 90 })
    })
    act(() => {
      fireEvent.click(item('모두 닫기'))
    })
    expect(confirm).not.toHaveBeenCalled()
    expect(store.getState().tabs).toEqual([HOME_SCREEN])
    expect(store.getState().active).toBe(HOME_SCREEN)
  })

  it('메뉴 키 · Shift+F10 으로도 열고(첫 항목 초점 · 화살표로 옮김), Esc 면 닫고 그 탭 단추로 초점', () => {
    const store = six()
    const view = render(<Harness store={store} />)
    const button = label(view.container, 'static_capa')
    button.focus()
    act(() => {
      fireEvent.keyDown(button, { key: 'ContextMenu' })
    })
    expect(menu()).not.toBeNull()
    expect(document.activeElement?.textContent).toBe('다른 탭 모두 닫기')
    act(() => {
      fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'ArrowDown' })
    })
    expect(document.activeElement?.textContent).toBe('모두 닫기')
    act(() => {
      fireEvent.keyDown(document.activeElement as HTMLElement, { key: 'Escape' })
    })
    expect(menu()).toBeNull()
    expect(document.activeElement).toBe(button)
    act(() => {
      fireEvent.keyDown(button, { key: 'F10', shiftKey: true })
    })
    expect(menu()?.getAttribute('aria-label')).toBe('Static Capa 탭 메뉴')
    // 같은 탭에 키 뒤 브라우저가 쏜 오른쪽 누름이 또 와도 메뉴는 하나.
    act(() => {
      fireEvent.contextMenu(tab(view.container, 'static_capa'))
    })
    expect(document.querySelectorAll('[data-testid="capa-tab-menu"]')).toHaveLength(1)
  })

  it('탭 줄 밖 오른쪽 누름은 가로채지 않는다(브라우저 메뉴 그대로) · 메뉴 밖 누름은 닫기만', () => {
    const store = six()
    const view = render(
      <>
        <p>DEMO 본문</p>
        <Harness store={store} />
      </>,
    )
    const outside = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: 50, clientY: 400 })
    act(() => {
      view.getByText('DEMO 본문').dispatchEvent(outside)
    })
    expect(outside.defaultPrevented).toBe(false)
    expect(menu()).toBeNull()
    act(() => {
      fireEvent.contextMenu(tab(view.container, 'static_capa'), { clientX: 200, clientY: 90 })
    })
    act(() => {
      fireEvent.pointerDown(view.getByText('DEMO 본문'))
    })
    expect(menu()).toBeNull()
    expect(store.getState().tabs).toHaveLength(6)
  })

  it('닫을 탭이 없으면 흐린 항목 — 고정 HOME 과 탭 하나뿐이면 「다른 탭 모두 닫기」 는 누를 수 없다', () => {
    const store = createShellStore(HOME_SCREEN)
    store.getState().open('static_capa')
    const view = render(<Harness store={store} />)
    act(() => {
      fireEvent.contextMenu(tab(view.container, 'static_capa'), { clientX: 200, clientY: 90 })
    })
    expect(item('다른 탭 모두 닫기').disabled).toBe(true)
    expect(item('모두 닫기').disabled).toBe(false)
    expect(closingTabs(store.getState(), 'static_capa', 'others')).toEqual([])
  })

  it('고정 탭이 하나도 없을 때 「모두 닫기」 는 지금 탭 하나를 남긴다(마지막 탭은 닫지 않음)', () => {
    const store = six()
    localEditsStore.setState({ edits: {} })
    store.getState().togglePin(HOME_SCREEN)
    expect(runCloseMany(store, 'static_capa', 'all', TEXTS.leave)).toBe(true)
    expect(store.getState().tabs).toEqual(['standard_target_capa'])
    expect(store.getState().active).toBe('standard_target_capa')
  })
})
